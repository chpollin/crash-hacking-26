import { h } from "../shared/dom.js";
import { originName, placeRoles, roleLabel } from "./labels.js";

export function addSourceLines(container, claims) {
  const origins = new Set();
  const statements = new Set();
  const identities = new Set();
  const reviews = new Set();
  const coordinates = new Set();
  for (const claim of claims) {
    origins.add(originName(claim.origin));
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
  const roles = [...new Set(claims.map((claim) => roleLabel(placeRoles, claim.role)))];
  return `${roles.join(", ")} (${[...origins].map((origin) => origin.toLowerCase()).join(", ")} evidence)`;
}
