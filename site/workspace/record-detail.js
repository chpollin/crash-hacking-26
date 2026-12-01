import { h, icon, safeUrl } from "../shared/dom.js";
import { dateRoles, MISSING, originName, personRoles, placeRoles, roleLabel, yearText } from "./labels.js";

function datum(label, value) {
  return [h("dt", {}, label), h("dd", {}, value ?? MISSING)];
}

function sourceLink(url, label) {
  const href = safeUrl(url);
  return href && h("a", { href, text: label });
}

function assertionNotes(entry) {
  const identity = entry.identity ?? {};
  const notes = [];
  if (entry.value && entry.value !== entry.label) notes.push(`Catalogue wording “${entry.value}”`);
  if (entry.status === "proposed" || entry.status === "doubted") notes.push(`${entry.status === "doubted" ? "Disputed" : "Proposed"} assertion`);
  else if (entry.review === true) notes.push("Assertion reviewed");
  if (entry.producer?.startsWith?.("rule:provider-spatial-")) notes.push("Place role assigned by collection rule");
  const match = identity.status ?? entry.identityStatus;
  if (match === "proposed" || match === "doubted") notes.push(`${match === "doubted" ? "Disputed" : "Proposed"} identity match`);
  else if (identity.review === true) notes.push("Identity reviewed");
  return notes.join(". ");
}

function linkedAssertions(entries, roles) {
  return entries?.length && h("ul", { class: "ws-claim-list" }, entries.map(entry => {
    const label = entry.label || entry.value || entry.id || MISSING;
    const role = roleLabel(roles, entry.role);
    const notes = assertionNotes(entry);
    return h("li", {}, sourceLink(entry.identity?.uri, label) || label,
      ` — ${role}`, notes && h("small", { class: "ws-field-note", text: notes }));
  }));
}

function interpretation(detail, typeName) {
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
    ["rolle", "Place", linkedAssertions(detail.places, placeRoles)],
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

function datingSummary(detail) {
  const { time } = detail;
  const date = yearText(time);
  if (date === MISSING) return null;
  const label = { creation: "Created", publication: "Published" }[time.role]
    ?? (Object.hasOwn(dateRoles, time.role) ? dateRoles[time.role] : "Dating");
  const origin = time.origin === "institution" ? "From the institution"
    : time.origin && time.origin !== "unknown" ? originName(time.origin) : null;
  const status = { proposal: "Proposed", proposed: "Proposed", doubted: "Disputed",
    disputed: "Disputed", confirmed: "Confirmed" }[time.status];
  const provenance = status === "Proposed" && time.origin === "llm"
    ? "Model proposal" : [status, origin].filter(Boolean).join(", ");
  const wording = originalValues(detail.rawDate ?? time.raw).filter(value => value.trim() !== date);
  return datum(label, [
    h("span", { text: date }),
    provenance && h("small", { class: "ws-field-note", text: provenance }),
    wording.length > 0 && h("small", { class: "ws-field-note" },
      h("span", { class: "ws-field-note-label", text: "Catalogue wording" }), wording.join(", ")),
  ]);
}

export function recordPreview(detail, row, sourceLabel = "Image source") {
  const credit = String(detail.attribution ?? "").trim();
  const image = detail.image;
  const source = safeUrl(detail.sourceUrl);
  const rights = safeUrl(image?.rightsUrl ?? detail.rightsUrl);
  const url = source && previewRights(rights, credit) && safeUrl(image?.url);
  const imageRightsName = rightsName(rights, image?.rights);
  return url && h("figure", { class: "ws-object-preview" },
    h("img", { src: url, alt: row.title || "Object preview", decoding: "async", onerror: event => {
      const failed = event.currentTarget;
      failed.closest("figure").classList.add("ws-image-unavailable");
      failed.replaceWith(h("p", { class: "ws-preview-note", role: "status", text: "Image could not be loaded." }));
    } }),
    h("figcaption", {},
      h("span", { class: "ws-image-credit", text: credit || row.collectionName }),
      h("span", { class: "ws-image-links" }, sourceLink(source, sourceLabel),
        h("a", { href: rights, "aria-label": imageRightsName ? `Image rights: ${imageRightsName}` : "Image rights",
          text: imageRightsName || "Image rights" }))));
}

export function detailNodes(detail, row, typeName) {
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
  const dating = datingSummary(detail);
  const originalDate = originalValues(detail.rawDate ?? detail.time?.raw);
  const dates = [["Created", "created"], ["Issued", "issued"], ["Date", "date"], ["Period", "temporal"]]
    .map(([label, field]) => [label, originalValues(fields[field]).filter(value =>
      !dating || (detail.time.sourceField && detail.time.sourceField !== field) || !originalDate.includes(value))]);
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
    const wording = originalValues(values);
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
  return [h("div", { class: "ws-object-card" }, preview,
    h("div", { class: "ws-object-metadata" },
      !preview && h("p", { class: "ws-preview-note", text: "No image preview available." }),
      h("div", { class: "ws-object-fields" },
        h("section", {}, h("h3", { text: "Catalogue metadata" }),
          h("dl", { class: "ws-object-summary" }, typeSummary, dating, summary, ...visibleRights)),
        interpretation(detail, typeName)),
      h("div", { class: "ws-object-links" }, !preview && sourceLink(detail.sourceUrl, "Open original record"),
        sourceLink(detail.kulturpoolUrl, "View in Kulturpool"), evidenceFile)))];
}
