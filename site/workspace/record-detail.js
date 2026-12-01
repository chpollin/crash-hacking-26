import { h, safeUrl } from "../shared/dom.js";
import { UNKNOWN_TYPE } from "./selection.js";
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
      datum("Object type", typeName(rule?.id ?? UNKNOWN_TYPE)),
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

export function detailNodes(detail, row, typeName) {
  const credit = String(detail.attribution ?? "").trim();
  const image = detail.image;
  const source = safeUrl(detail.sourceUrl);
  const rights = safeUrl(image?.rightsUrl ?? detail.rightsUrl);
  const url = source && previewRights(rights, credit) && safeUrl(image?.url);
  const preview = url && h("figure", {}, h("img", { src: url, alt: "", decoding: "async",
    onerror: (event) => event.target.closest("figure").remove() }), h("figcaption", {},
    credit ? h("span", { text: credit + " " }) : null, h("a", { href: source, text: "Image source" }), " ",
    h("a", { href: rights, text: image.rights || "Image rights" })));
  const rawPersonFields = ["creator", "contributor", "subject"].some((key) =>
    detail.originalFields?.[key]?.some((value) => String(value ?? "").trim()));
  return [
    preview,
    h("dl", {},
      datum("Identifier", row.id),
      datum("Kulturpool", sourceLink(detail.kulturpoolUrl, row.id)),
      datum("Original record", sourceLink(detail.sourceUrl, "Open original record") || MISSING),
      datum("Object rights", sourceLink(detail.rightsUrl, detail.rights || detail.rightsUrl) || detail.rights),
      datum("Metadata rights", sourceLink(detail.metadataRights, detail.metadataRights) || detail.metadataRights || MISSING),
      datum("Dating", yearText(detail.time)),
      datum("Dating role", roleLabel(dateRoles, detail.time?.role)),
      datum("Dating origin", originName(detail.time?.origin)),
      datum("Dating status", statusName(detail.time?.status)),
      datum("Dating reviewed by a person", reviewName(detail.time?.review)),
      datum("Original dating", sourceValue(detail.rawDate))),
    h("h3", { text: "Object type evidence" }), typeEvidence(detail, typeName),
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
  ].filter(Boolean);
}
