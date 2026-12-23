import { h } from "../shared/dom.js";
import { placeRoleName } from "./labels.js";

const STATED_BY = {
  institution: "stated by the institution",
  authority: "from an authority record",
  rule: "added by a rule",
  llm: "added by a language model (LLM)",
};

export function statedBy(claims) {
  return [...new Set(claims.map((claim) => STATED_BY[claim.origin] ?? "source not recorded"))].join(" and ");
}

export function addSourceLines(container, claims) {
  const statements = new Set();
  const identities = new Set();
  const reviews = new Set();
  const coordinates = new Set();
  for (const claim of claims) {
    statements.add(claim.status ?? "Unknown");
    identities.add(claim.identityStatus ?? "Unknown");
    reviews.add(claim.review === true ? "Verified by a person" : "No recorded human verification");
    if (claim.coordinateSource) coordinates.add(claim.coordinateSource);
  }
  const facts = [
    ["Statement status", statements],
    ["Identity status", identities],
    ["Review", reviews],
    ...(coordinates.size ? [["Coordinates", coordinates]] : []),
  ];
  container.append(h("dl", { class: "wg-evidence" }, facts.flatMap(([label, values]) => [
    h("dt", { text: label }), h("dd", { text: [...values].join(", ") }),
  ])));
  const roles = [...new Set(claims.map((claim) => placeRoleName(claim.role)))];
  return `${roles.join(", ")}, ${statedBy(claims)}`;
}
