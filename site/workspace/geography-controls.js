import { h, icon } from "../shared/dom.js";
import { placeRoles, UNCHECKED, UNEXPLAINED_PLACE } from "./labels.js";
import { DEG } from "./geography-canvas.js";

export function button(text, onclick, name) {
  return h("button", { type: "button", text, "aria-label": name, onclick });
}

export function tool(name, label, action) {
  return h("button", { type: "button", "aria-label": label, "data-tip": label, onclick: action }, icon(name));
}

export function placeLegend({
  options, pinnedRole, fixedRole, availableRoles, proposals, hasSelection, change, swatch, isCube,
}) {
  const { roles, includeProposed } = options;
  const toggleRole = role => {
    const geographyRoles = roles.includes(role) ? roles.filter(current => current !== role) : [...roles, role];
    change({ geographyRoles, geographyControl: `role-${role}` });
  };
  const toggleProposals = () => change({
    unknownPlaceProposals: !options.unknownPlaceProposals, geographyControl: "role-unknown",
  });
  const visibleRoles = Object.keys(placeRoles).filter(role => availableRoles.has(role) || pinnedRole === role);
  if (proposals.size > 0) visibleRoles.push("unknown");
  const showsProposals = includeProposed || options.unknownPlaceProposals;
  const mark = isCube ? "dot" : "circle";
  const explanation = [
    isCube ? "A dot stands above its place, at the height of its year. The scale shows the years for the place named above it."
      : "A circle stands for the objects of one place.",
    visibleRoles.includes("unknown") && `${UNEXPLAINED_PLACE}: the record does not say whether the object was made, found or kept there or shows the place.`,
    showsProposals && `${UNCHECKED}: a rule or a language model (LLM) matched the place${isCube ? " or read the date" : ""}. No person has confirmed it.`,
    isCube && "A vertical line stands for a date that covers several years.",
  ].filter(Boolean).join("\n");
  const roleLegend = hasSelection && visibleRoles.length > 0 && h("fieldset", { class: "wg-role-legend" },
    h("legend", { class: "visually-hidden", text: "Place roles" }),
    visibleRoles.map(role => h("label", {},
      h("input", { type: "checkbox", checked: role === "unknown" ? options.unknownPlaceProposals : roles.includes(role),
        disabled: fixedRole, "data-geography-control": `role-${role}`,
        onchange: () => role === "unknown" ? toggleProposals() : toggleRole(role) }),
      swatch(role), h("span", { text: role === "unknown" ? UNEXPLAINED_PLACE : placeRoles[role] }))),
    showsProposals && h("span", { class: "wg-key" },
      h("span", { class: "wg-proposal-key", "aria-hidden": "true" }), UNCHECKED),
    h("span", { class: "wg-key" },
      h("span", { class: "wg-size-key", "aria-hidden": "true" }), `Larger ${mark}, more objects`),
    h("button", { type: "button", class: "wg-info", "aria-label": "Explain the marks", "data-tip": explanation }, icon("info", 18)));
  return { roleLegend, toggleProposals };
}

export function cameraControls({ isCube, perspectives, change, regions }) {
  return h("div", { class: "wg-actions wg-camera", role: "group", "aria-label": "Camera controls" },
    perspectives,
    // Dragging turns the cube. The buttons are the way without a pointer and stay closed until needed.
    isCube && h("details", { class: "wg-orbit-tools" }, h("summary", { text: "Turn" }),
      h("div", {},
        button("Turn left", () => change({ yaw: -15 * DEG })),
        button("Turn right", () => change({ yaw: 15 * DEG })),
        button("Tilt up", () => change({ pitch: 8 * DEG })),
        button("Tilt down", () => change({ pitch: -8 * DEG })))),
    h("div", { class: "wg-button-group", role: "group", "aria-label": "Zoom" },
      h("span", { text: "Zoom", "aria-hidden": "true" }),
      tool("minus", "Zoom out", () => change({ zoom: 0.8 })),
      tool("plus", "Zoom in", () => change({ zoom: 1.25 }))),
    h("div", { class: "wg-button-group", role: "group", "aria-label": "Region" }, regions),
  );
}
