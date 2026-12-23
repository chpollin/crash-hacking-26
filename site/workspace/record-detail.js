import { h, icon, safeUrl } from "../shared/dom.js";
import { dateRoles, MISSING, originName, personRoles, placeRoles, roleLabel, yearText } from "./labels.js";
import { proposalValueMatches } from "./proposal-filter.js";

function datum(label, value) {
  return [h("dt", {}, label), h("dd", {}, value ?? MISSING)];
}

function sourceLink(url, label) {
  const href = safeUrl(url);
  return href && h("a", { href, text: label });
}

const statusLabels = {
  proposal: "Proposed", proposed: "Proposed",
  // A link is doubted when its authority record names another place or could not be read.
  doubted: "Unconfirmed", disputed: "Unconfirmed",
  confirmed: "Confirmed",
};
const statusName = status => Object.hasOwn(statusLabels, status) ? statusLabels[status] : null;

export function proposalMethods(entry) {
  const identity = entry.identity ?? {};
  const notes = [];
  if (entry.status === "proposed" && entry.producer?.startsWith("llm:")) notes.push(`LLM proposal (${entry.producer.slice(4)}) from the ${entry.sourceField || "catalogue record"}: “${entry.value || entry.label}”`);
  if (identity.producer?.startsWith("rule:") && statusName(identity.status ?? entry.identityStatus) === "Proposed") {
    const id = identity.uri?.match(/\/gnd\/([\w-]+)\/?$/)?.[1];
    notes.push(id ? `Rule proposal: GND name match ${id} (${identity.producer})` : `Rule proposal: ${identity.producer}`);
    if (id && entry.coordinateSource === identity.uri) notes.push("Coordinates from GND");
  }
  return notes;
}

function assertionNotes(entry, wordingShown) {
  const identity = entry.identity ?? {};
  const notes = proposalMethods(entry);
  if (!wordingShown && entry.origin === "institution" && entry.value && entry.value !== entry.label) notes.push(`Catalogue wording “${entry.value}”`);
  const status = statusName(entry.status);
  if (status === "Proposed" && entry.producer?.startsWith("rule:")) notes.push(`Rule proposal: ${entry.producer}`);
  else if (status === "Unconfirmed" || (status === "Proposed" && !entry.producer?.startsWith("llm:"))) notes.push(`${status} assertion`);
  else if (entry.review === true) notes.push("Assertion reviewed");
  if (entry.role && entry.role !== "unknown" && entry.producer?.startsWith("rule:provider-spatial-")) {
    notes.push("Role assigned by collection rule");
  }
  if (identity.review === true) notes.push("Identity reviewed");
  return notes.join(". ");
}

function matchingValue(value, matches) {
  return matches ? h("mark", { class: "ws-proposal-match" }, value) : value;
}

function matchNote(matches) {
  return matches && h("small", { class: "ws-field-note", text: "Matches proposal filter" });
}

function linkedAssertions(entries, roles, displayed, state) {
  return entries?.length && h("ul", { class: "ws-claim-list" }, entries.map(entry => {
    const label = entry.label || entry.value || entry.id || MISSING;
    const role = roleLabel(roles, entry.role);
    const notes = assertionNotes(entry, displayed.get(entry.sourceField)?.has(entry.value));
    const matches = roles === placeRoles && proposalValueMatches("place", entry, state);
    const identity = entry.identity;
    const identityStatus = identity?.status ?? entry.identityStatus;
    const identityName = statusName(identityStatus);
    const uncertain = identityName === "Unconfirmed" || identityName === "Proposed";
    const linkLabel = identityName ? `${identityName} link` : "Authority link";
    const identityLink = identityStatus !== "unknown" && sourceLink(identity?.uri, linkLabel);
    return h("li", {}, matchingValue(label, matches), ` (${role})`,
      (identityLink || uncertain || notes) && h("small", { class: "ws-field-note" },
        identityLink || (uncertain && linkLabel), (identityLink || uncertain) && notes && ". ", notes),
      matchNote(matches));
  }));
}

function interpretation(detail, typeName, displayed, state, typeWording) {
  const types = new Map();
  for (const { id, value } of detail.typeEvidence ?? []) {
    if (!types.has(id)) types.set(id, new Set());
    types.get(id).add(value);
  }
  const typeList = types.size ? h("ul", { class: "ws-claim-list" }, [...types].map(([id, terms]) =>
    h("li", {}, typeName(id), h("small", { class: "ws-field-note", text: `Mapped from ${[...terms].join(", ")}` }))))
    : detail.rawTypes?.length ? ["Unclassified", typeWording.length > 0 && h("small", { class: "ws-field-note",
      text: `This tool has no type for “${typeWording.join("”, “")}”.` })] : null;
  const rows = [
    ["object-type", "Object type", typeList],
    ["rolle", "Place", linkedAssertions(detail.places, placeRoles, displayed, state)],
    ["person", "Person", linkedAssertions(detail.people, personRoles, displayed)],
  ].filter(([, , value]) => value);
  return rows.length ? h("section", { class: "ws-interpretation" },
    h("h3", { text: "How this tool reads the record" }),
    h("dl", {}, rows.flatMap(([symbol, label, value]) => datum(h("span", {}, icon(symbol), label), value)))) : null;
}
function previewRights(url, credit) {
  if (!url) return false;
  const { hostname, pathname } = new URL(url);
  if (hostname === "creativecommons.org" || hostname === "www.creativecommons.org") {
    if (/^\/publicdomain\/(zero|mark)\//.test(pathname)) return true;
    return /^\/licenses\/by(?:-nc)?(?:-sa|-nd)?\//.test(pathname) && Boolean(credit);
  }
  return hostname === "rightsstatements.org" && pathname.startsWith("/vocab/NoC-NC/");
}

function nonemptyValues(values) {
  return (Array.isArray(values) ? values : [values]).filter(value => typeof value === "string" && value.trim());
}

function originalValues(values) {
  return nonemptyValues(values).filter(value => !/^(?:https?:\/\/|urn:)/i.test(value));
}

function rightsName(url, label) {
  const href = safeUrl(url);
  if (href && /^(www\.)?creativecommons\.org$/.test(new URL(href).hostname)) {
    const path = new URL(href).pathname;
    if (path.startsWith("/publicdomain/mark/")) return "Public Domain Mark";
    if (path.startsWith("/publicdomain/zero/")) return "CC0 1.0";
  }
  if (label === "PDM") return "Public Domain Mark";
  return label;
}

/** A person often stands twice in a field, with and without years. The wording with years is shown. */
function withoutRepeatedNames(values) {
  const names = [...new Set(values.map(value => value.trim()))];
  return names.filter(name => !names.some(other => other !== name && other.startsWith(name)
    && /^\P{L}*\d\P{L}*$/u.test(other.slice(name.length))));
}

function datingSummary(detail, primaryWording, state, repeated) {
  const { time } = detail;
  const date = yearText(time);
  if (date === MISSING) return null;
  const catalogue = time.origin === "institution";
  const interpreted = catalogue && time.normalizationOrigin === "rule";
  const knownRole = Object.hasOwn(dateRoles, time.role);
  const label = interpreted ? "Catalogue date" : ({ creation: "Created", publication: "Published" }[time.role]
    ?? (knownRole ? dateRoles[time.role] : "Dating"));
  const origin = catalogue && !interpreted ? "From the institution"
    : !catalogue && time.origin && time.origin !== "unknown" ? originName(time.origin) : null;
  const status = statusName(time.status);
  const provenance = status === "Proposed" && ["llm", "llm-agent"].includes(time.origin)
    ? "Model proposal" : [status, origin].filter(Boolean).join(", ");
  const role = interpreted && knownRole && time.role !== "dating"
    ? `Read as ${dateRoles[time.role].toLowerCase()} date by a rule of this tool` : null;
  const wording = primaryWording.filter(value => value.trim() !== date);
  const matches = proposalValueMatches("date", time, state);
  return datum(label, [
    matchingValue(date, matches),
    (role || provenance) && h("small", { class: "ws-field-note", text: [role, provenance].filter(Boolean).join(". ") }),
    matchNote(matches),
    wording.length > 0 && h("small", { class: "ws-field-note" },
      h("span", { class: "ws-field-note-label", text: catalogue ? "Catalogue wording " : "Source wording " }),
      wording.join(", ")),
    repeated.length > 0 && h("small", { class: "ws-field-note", text: `Also recorded as ${repeated.join(", ")}` }),
  ]);
}

function primaryDateWording(detail, fields) {
  const { time } = detail;
  const own = originalValues(time?.raw ?? (time?.sourceField ? null : detail.rawDate));
  const supplied = originalValues(fields[time?.sourceField]);
  return own.flatMap(value => {
    const parts = value.split(" | ");
    return parts.every(part => supplied.includes(part)) ? parts : [value];
  });
}

function matchingDateSpans(detail, state) {
  const entries = [];
  for (const span of detail.timeSpans ?? []) {
    if (!proposalValueMatches("date", span, state)) continue;
    const time = detail.time;
    if (proposalValueMatches("date", time, state) && span["kp:producer"] === time.producer
        && span["kp:original"] === time.raw && span["kp:sourceField"] === time.sourceField
        && span["kp:timeRole"] === time.role && span["kp:begin"] === time.start && span["kp:end"] === time.end) continue;
    const value = span["kp:original"] || span["kp:edtf"] || yearText({ start: span["kp:begin"], end: span["kp:end"] });
    const role = roleLabel(dateRoles, span["kp:timeRole"]);
    entries.push(h("li", {}, matchingValue(value, true), ` (${role})`,
      h("small", { class: "ws-field-note", text: [span["kp:producer"], span["kp:sourceField"]].filter(Boolean).join(", ") }),
      matchNote(true)));
  }
  return entries.length ? datum("Proposed dating", h("ul", { class: "ws-claim-list" }, entries)) : null;
}

export function imagePlaceholder(message = "No image preview available.") {
  return h("div", { class: "ws-image-placeholder" }, icon("image", 28), h("span", { text: message }));
}

export function recordImage(detail) {
  const credit = String(detail.attribution ?? "").trim();
  const image = detail.image;
  const source = safeUrl(detail.sourceUrl);
  const rights = safeUrl(image?.rightsUrl ?? detail.rightsUrl);
  const url = source && previewRights(rights, credit) && safeUrl(image?.url);
  return url && { url, credit, source, rights, imageRightsName: rightsName(rights, image?.rights) };
}

/** The card names the original record among its links, so it passes no label for a second link under the image. */
export function recordPreview(detail, row, sourceLabel = "Image source") {
  const image = recordImage(detail);
  if (!image) return null;
  const { url, credit, source, rights, imageRightsName } = image;
  return h("figure", { class: "ws-object-preview" },
    h("img", { src: url, alt: row.title || "Object preview", decoding: "async", onerror: event => {
      const failed = event.currentTarget;
      failed.closest("figure").classList.add("ws-image-unavailable");
      failed.replaceWith(imagePlaceholder("Image could not be loaded."));
    } }),
    h("figcaption", {},
      h("span", { class: "ws-image-credit", text: credit || row.collectionName }),
      h("span", { class: "ws-image-links" }, sourceLabel && sourceLink(source, sourceLabel),
        h("a", { href: rights, "aria-label": imageRightsName ? `Image rights: ${imageRightsName}` : "Image rights",
          text: imageRightsName || "Image rights" }))));
}

export function detailNodes(detail, row, typeName, state) {
  const preview = recordPreview(detail, row, null);
  const rights = safeUrl(detail.image?.rightsUrl ?? detail.rightsUrl);
  const fields = detail.originalFields ?? {};
  const rawTypes = detail.rawTypes ?? [];
  const sourceValues = nonemptyValues(fields["dc:type"]);
  if (!sourceValues.length) sourceValues.push(...nonemptyValues(rawTypes
    .filter(({ sourceField }) => sourceField === "dc:type").map(({ value }) => value)));
  const sourceLabels = originalValues(sourceValues);
  const sourceTypes = sourceLabels.length ? sourceLabels : sourceValues;
  const mediaTypes = fields["edm:type"] ?? rawTypes.filter(({ sourceField }) => sourceField === "edm:type").map(({ value }) => value);
  const typeSummary = sourceTypes.length ? datum("Catalogue type", h("ul", { class: "ws-source-types", role: "list" },
    sourceTypes.map(value => h("li", {}, /^https?:\/\//i.test(value) ? sourceLink(value, value) || value : value)))) : null;
  const primaryWording = primaryDateWording(detail, fields);
  const dated = yearText(detail.time) !== MISSING;
  const shownDates = new Set(dated ? [yearText(detail.time), ...primaryWording.map(value => value.trim())] : []);
  const dateFields = [["Created", "created"], ["Issued", "issued"], ["Date", "date"], ["Period", "temporal"]];
  const dateValues = field => originalValues(fields[field]).filter(value => !shownDates.has(value.trim()));
  const repeated = dateFields.filter(([, field]) => field !== detail.time?.sourceField
    && originalValues(fields[field]).some(value => shownDates.has(value.trim()))).map(([label]) => label);
  const dating = datingSummary(detail, primaryWording, state, repeated);
  const dates = dateFields.map(([label, field]) => [label, dateValues(field)]);
  // The museum exports standalone AÖMV inventory numbers in currentLocation.
  const inventory = [];
  const locations = originalValues(fields.currentLocation).flatMap(value => {
    const text = value.replace(/^\s*;\s*/, "").trim();
    if ((detail.collectionId ?? row.collectionId) === "volkskundemuseum-wien" && /^AÖMV\/\d[\d.]*$/.test(text)) {
      inventory.push(text);
      return [];
    }
    return [text];
  });
  const displayed = new Map();
  const summary = [
    ["Source media type", sourceTypes.length ? null : mediaTypes], ...dates, ["Creator", fields.creator, "creator"],
    ["Contributor", fields.contributor, "contributor"], ["Place", fields.spatial, "spatial"],
    ["Current location", locations, "currentLocation"], ["Inventory number", inventory],
    ["Coverage", dateValues("coverage"), "coverage"], ["Subject", fields.subject, "subject"],
  ].flatMap(([label, values, field]) => {
    const wording = originalValues(values).filter(value =>
      !(["Creator", "Contributor"].includes(label) && /^placeholder#p\d+$/i.test(value.trim())));
    if (field) displayed.set(field, new Set(wording));
    const shown = ["Creator", "Contributor"].includes(label) ? withoutRepeatedNames(wording) : wording;
    return shown.length ? datum(label, shown.join(", ")) : [];
  });
  const original = safeUrl(detail.sourceUrl);
  const objectRights = safeUrl(detail.rightsUrl);
  const metadataRights = safeUrl(detail.metadataRights);
  const visibleRights = [
    (objectRights || detail.rights) && (!preview || objectRights !== rights)
      && datum("Object rights", sourceLink(objectRights, rightsName(objectRights, detail.rights) || "Rights statement")
        || rightsName(objectRights, detail.rights)),
    metadataRights && datum("Metadata rights", sourceLink(metadataRights, rightsName(metadataRights) || "Rights statement")),
  ];
  const evidenceFile = h("a", {
    download: `${row.id}.json`,
    href: "data:application/json;charset=utf-8," + encodeURIComponent(JSON.stringify({ ...detail, id: row.id }, null, 2)),
    text: "Data file (JSON)",
  });
  return [h("div", { class: "ws-object-card" }, preview || imagePlaceholder(),
    h("div", { class: "ws-object-metadata" },
      h("div", { class: "ws-object-fields" },
        h("section", {}, h("h3", { text: "Catalogue metadata" }),
          h("dl", { class: "ws-object-summary" }, dating, matchingDateSpans(detail, state), typeSummary, summary, ...visibleRights)),
        interpretation(detail, typeName, displayed, state, sourceLabels)),
      h("div", { class: "ws-object-links" }, sourceLink(detail.kulturpoolUrl, "Kulturpool record"),
        original && sourceLink(original, `Original record (${new URL(original).hostname.replace(/^www\./, "")})`), evidenceFile)))];
}
