import { h, safeUrl } from "../shared/dom.js";
import { dateRoles, MISSING, originName, personRoles, placeRoles, roleLabel, yearText } from "./labels.js";

const statusName = value => value === "unknown" ? "Undetermined" : value ?? MISSING;
const reviewName = (value) => value === true ? "Yes" : value === false ? "No" : MISSING;

function datum(label, value) {
  return [h("dt", { text: label }), h("dd", {}, value ?? MISSING)];
}

function sourceLink(url, label) {
  const href = safeUrl(url);
  return href && h("a", { href, text: label });
}

function sourceValue(value) {
  if (value == null || value === "") return MISSING;
  if (Array.isArray(value)) return value.length ? value.map(sourceValue).join("; ") : MISSING;
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}

function assertions(entries, roles = personRoles) {
  if (!entries?.length) return h("p", { text: MISSING });
  return h("ul", { class: "ws-evidence" }, entries.map((entry) => h("li", {},
    h("strong", { text: entry.label ?? entry.id ?? MISSING }),
    h("dl", {},
      datum("Role", roleLabel(roles, entry.role)),
      datum("Source field", entry.sourceField),
      datum("Source wording", entry.value),
      datum("Assertion origin", originName(entry.origin)),
      datum("Assertion status", statusName(entry.status)),
      datum("Assertion reviewed by a person", reviewName(entry.review)),
      entry.producer ? datum("Assertion producer", sourceValue(entry.producer)) : null,
      entry.run ? datum("Extraction run", sourceValue(entry.run)) : null,
      datum("Identity match status", statusName(entry.identity?.status ?? entry.identityStatus)),
      entry.identity?.uri ? datum("Identity match source", sourceLink(entry.identity.uri, entry.identity.uri) || entry.identity.uri) : null,
      entry.identity?.origin ? datum("Identity match origin", originName(entry.identity.origin)) : null,
      entry.identity?.producer ? datum("Identity match producer", sourceValue(entry.identity.producer)) : null,
      entry.identity?.uri ? datum("Identity match reviewed by a person", reviewName(entry.identity.review)) : null,
      entry.coordinateSource ? datum("Coordinate source", sourceLink(entry.coordinateSource, entry.coordinateSource) || entry.coordinateSource) : null,
      entry.ref ? datum("Evidence reference", sourceValue(entry.ref)) : null))));
}

function typeEvidence(detail, typeName) {
  const raw = detail.rawTypes ?? [];
  const mapped = detail.typeEvidence ?? [];
  if (!raw.length) return h("p", { text: MISSING });
  return h("ul", { class: "ws-evidence" }, raw.map(({ sourceField, value }) => {
    const rule = mapped.find((entry) => entry.sourceField === sourceField && entry.value === value);
    return h("li", {}, h("strong", { text: value }), h("dl", {},
      datum("Source field", sourceField),
      rule ? datum("Mapped type", typeName(rule.id)) : null,
      rule ? datum("Mapping rule", rule.ruleId) : null,
      rule?.provider ? datum("Rule scope", rule.provider === "*" ? "All collections" : rule.provider) : null));
  }));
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
  const rawPersonFields = ["creator", "contributor", "subject"].some((key) =>
    detail.originalFields?.[key]?.some((value) => String(value ?? "").trim()));
  const objectRights = safeUrl(detail.rightsUrl);
  const metadataRights = safeUrl(detail.metadataRights);
  const visibleRights = [
    (objectRights || detail.rights) && (!preview || objectRights !== rights)
      && datum("Object rights", sourceLink(objectRights, rightsName(objectRights, detail.rights) || "Rights statement")
        || rightsName(objectRights, detail.rights)),
    metadataRights && datum("Metadata rights", sourceLink(metadataRights, rightsName(metadataRights) || "Rights statement")),
  ];
  const evidence = h("details", {}, h("summary", { text: "Record evidence" }),
    h("dl", {},
      datum("Kulturpool ID", sourceLink(detail.kulturpoolUrl, row.id) || row.id),
      datum("Object rights", sourceLink(detail.rightsUrl, detail.rights || detail.rightsUrl) || detail.rights),
      datum("Metadata rights", sourceLink(detail.metadataRights, detail.metadataRights) || detail.metadataRights || MISSING),
      datum("Dating", yearText(detail.time)),
      datum("Dating role", roleLabel(dateRoles, detail.time?.role)),
      datum("Dating origin", originName(detail.time?.origin)),
      datum("Dating status", statusName(detail.time?.status)),
      datum("Dating reviewed by a person", reviewName(detail.time?.review)),
      datum("Original dating", sourceValue(detail.rawDate))),
    h("h3", { text: "Object type evidence" }),
    rawTypes.length && !detail.typeEvidence?.length && h("p", { text: "No matching type rule." }),
    typeEvidence(detail, typeName),
    h("h3", { text: "Place assertions" }), assertions(detail.places, placeRoles),
    h("h3", { text: "Person assertions" }),
    !detail.people?.length && rawPersonFields
      ? h("p", { text: "No identified person. See original fields." })
      : assertions(detail.people),
    h("h3", { text: "Original fields" }),
    h("dl", {}, Object.entries(detail.originalFields ?? {}).flatMap(([key, value]) => datum(key, sourceValue(value)))),
    ["statements", "timeSpans"].some((key) => detail[key]?.length)
      ? h("details", {}, h("summary", { text: "Full statement evidence" }),
        h("ol", {}, ["statements", "timeSpans"].flatMap((key) =>
          (detail[key] ?? []).map((statement) => h("li", {}, h("pre", { text: JSON.stringify(statement, null, 2) })))))) : null
  );
  return [h("div", { class: "ws-object-card" }, preview,
    h("div", { class: "ws-object-metadata" },
      !preview && h("p", { class: "ws-preview-note", text: "No image preview available." }),
      h("dl", { class: "ws-object-summary" }, typeSummary, dating, summary, ...visibleRights),
      h("div", { class: "ws-object-links" }, !preview && sourceLink(detail.sourceUrl, "Open original record"),
        sourceLink(detail.kulturpoolUrl, "View in Kulturpool")),
      evidence))];
}
