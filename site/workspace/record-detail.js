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

export function proposalMethods(entry) {
  const identity = entry.identity ?? {};
  const notes = [];
  if (entry.status === "proposed" && entry.producer?.startsWith("llm:")) notes.push(`LLM proposal (${entry.producer.slice(4)}) from the ${entry.sourceField || "catalogue record"}: “${entry.value || entry.label}”`);
  if (identity.producer?.startsWith("rule:") && identity.status === "proposed") {
    const id = identity.uri?.match(/\/gnd\/([\w-]+)\/?$/)?.[1];
    notes.push(id ? `Rule proposal: GND name match ${id} (${identity.producer})` : `Rule proposal: ${identity.producer}`);
    if (id && entry.coordinateSource === identity.uri) notes.push("Coordinates from GND");
  }
  return notes;
}

function assertionNotes(entry) {
  const identity = entry.identity ?? {};
  const notes = proposalMethods(entry);
  if (entry.value && entry.value !== entry.label) notes.push(`Catalogue wording “${entry.value}”`);
  if (entry.status === "proposed" && entry.producer?.startsWith("rule:")) notes.push(`Rule proposal: ${entry.producer}`);
  else if ((entry.status === "proposed" && !entry.producer?.startsWith("llm:")) || entry.status === "doubted") notes.push(`${entry.status === "doubted" ? "Disputed" : "Proposed"} assertion`);
  else if (entry.review === true) notes.push("Assertion reviewed");
  if (entry.producer?.startsWith?.("rule:provider-spatial-")) notes.push("Place role assigned by collection rule");
  const match = identity.status ?? entry.identityStatus;
  if ((match === "proposed" && !identity.producer?.startsWith("rule:")) || match === "doubted") notes.push(`${match === "doubted" ? "Disputed" : "Proposed"} identity match`);
  else if (identity.review === true) notes.push("Identity reviewed");
  return notes.join(". ");
}

function matchingValue(value, matches) {
  return matches ? h("mark", { class: "ws-proposal-match" }, value) : value;
}

function matchNote(matches) {
  return matches && h("small", { class: "ws-field-note", text: "Matches proposal filter" });
}

function linkedAssertions(entries, roles, state) {
  return entries?.length && h("ul", { class: "ws-claim-list" }, entries.map(entry => {
    const label = entry.label || entry.value || entry.id || MISSING;
    const role = roleLabel(roles, entry.role);
    const notes = assertionNotes(entry);
    const matches = proposalValueMatches("place", entry, state);
    return h("li", {}, matchingValue(sourceLink(entry.identity?.uri, label) || label, matches),
      ` — ${role}`, notes && h("small", { class: "ws-field-note", text: notes }), matchNote(matches));
  }));
}

function interpretation(detail, typeName, state) {
  const types = new Map();
  for (const { id, value } of detail.typeEvidence ?? []) {
    if (!types.has(id)) types.set(id, new Set());
    types.get(id).add(value);
  }
  const typeList = types.size ? h("ul", { class: "ws-claim-list" }, [...types].map(([id, terms]) =>
    h("li", {}, typeName(id), h("small", { class: "ws-field-note", text: `Mapped from ${[...terms].join(", ")}` }))))
    : detail.rawTypes?.length ? "No matching type rule" : null;
  const rows = [
    ["object-type", "Object type", typeList],
    ["rolle", "Place", linkedAssertions(detail.places, placeRoles, state)],
    ["person", "Person", linkedAssertions(detail.people, personRoles)],
  ].filter(([, , value]) => value);
  return rows.length ? h("section", { class: "ws-interpretation" },
    h("h3", { text: "Catalogue interpretation" }),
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
  return nonemptyValues(values).filter(value => !/^https?:\/\//i.test(value));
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

function datingSummary(detail, state) {
  const { time } = detail;
  const date = yearText(time);
  if (date === MISSING) return null;
  const label = { creation: "Created", publication: "Published" }[time.role]
    ?? (Object.hasOwn(dateRoles, time.role) ? dateRoles[time.role] : "Dating");
  const origin = time.origin === "institution" ? "From the institution"
    : time.origin && time.origin !== "unknown" ? originName(time.origin) : null;
  const status = { proposal: "Proposed", proposed: "Proposed", doubted: "Disputed",
    disputed: "Disputed", confirmed: "Confirmed" }[time.status];
  const provenance = status === "Proposed" && ["llm", "llm-agent"].includes(time.origin)
    ? "Model proposal" : [status, origin].filter(Boolean).join(", ");
  const wording = originalValues(detail.rawDate ?? time.raw).filter(value => value.trim() !== date);
  const matches = proposalValueMatches("date", time, state);
  return datum(label, [
    matchingValue(date, matches),
    provenance && h("small", { class: "ws-field-note", text: provenance }),
    matchNote(matches),
    wording.length > 0 && h("small", { class: "ws-field-note" },
      h("span", { class: "ws-field-note-label", text: "Catalogue wording" }), wording.join(", ")),
  ]);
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
    entries.push(h("li", {}, matchingValue(value, true), ` — ${role}`,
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
      h("span", { class: "ws-image-links" }, sourceLink(source, sourceLabel),
        h("a", { href: rights, "aria-label": imageRightsName ? `Image rights: ${imageRightsName}` : "Image rights",
          text: imageRightsName || "Image rights" }))));
}

export function detailNodes(detail, row, typeName, state) {
  const preview = recordPreview(detail, row, "Open original record");
  const rights = safeUrl(detail.image?.rightsUrl ?? detail.rightsUrl);
  const fields = detail.originalFields ?? {};
  const rawTypes = detail.rawTypes ?? [];
  const sourceValues = nonemptyValues(fields["dc:type"]);
  if (!sourceValues.length) sourceValues.push(...nonemptyValues(rawTypes
    .filter(({ sourceField }) => sourceField === "dc:type").map(({ value }) => value)));
  const sourceLabels = originalValues(sourceValues);
  const sourceTypes = sourceLabels.length ? sourceLabels : sourceValues;
  const mediaTypes = fields["edm:type"] ?? rawTypes.filter(({ sourceField }) => sourceField === "edm:type").map(({ value }) => value);
  const typeSummary = sourceTypes.length ? datum("Source type", h("ul", { class: "ws-source-types", role: "list" },
    sourceTypes.map(value => h("li", {}, /^https?:\/\//i.test(value) ? sourceLink(value, value) || value : value)))) : null;
  const dating = datingSummary(detail, state);
  const originalDate = originalValues(detail.rawDate ?? detail.time?.raw);
  const dates = [["Created", "created"], ["Issued", "issued"], ["Date", "date"], ["Period", "temporal"]]
    .map(([label, field]) => [label, originalValues(fields[field]).filter(value =>
      !(field === "date" && dating && value.trim() === yearText(detail.time))
      && (!dating || (detail.time.sourceField && detail.time.sourceField !== field) || !originalDate.includes(value)))]);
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
  const summary = [
    ["Source media type", sourceTypes.length ? null : mediaTypes], ...dates, ["Creator", fields.creator],
    ["Contributor", fields.contributor], ["Place", fields.spatial],
    ["Current location", locations], ["Inventory number", inventory],
    ["Coverage", fields.coverage], ["Subject", fields.subject],
  ].flatMap(([label, values]) => {
    const wording = originalValues(values).filter(value =>
      !(["Creator", "Contributor"].includes(label) && /^placeholder#p\d+$/i.test(value.trim())));
    return wording.length ? datum(label, wording.join(", ")) : [];
  });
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
    text: "Evidence (JSON)",
  });
  return [h("div", { class: "ws-object-card" }, preview || imagePlaceholder(),
    h("div", { class: "ws-object-metadata" },
      h("div", { class: "ws-object-fields" },
        h("section", {}, h("h3", { text: "Catalogue metadata" }),
          h("dl", { class: "ws-object-summary" }, dating, matchingDateSpans(detail, state), typeSummary, summary, ...visibleRights)),
        interpretation(detail, typeName, state)),
      h("div", { class: "ws-object-links" }, !preview && sourceLink(detail.sourceUrl, "Open original record"),
        sourceLink(detail.kulturpoolUrl, "View in Kulturpool"), evidenceFile)))];
}
