import { h, icon } from "../shared/dom.js";
import { placeRoles } from "./labels.js";
import { DEG } from "./geography-canvas.js";

export function button(text, onclick, name) {
  return h("button", { type: "button", text, "aria-label": name, onclick });
}

export function tool(name, label, action) {
  return h("button", { type: "button", "aria-label": label, "data-tip": label, onclick: action }, icon(name));
}

export function placeLegend({
  options, pinnedRole, fixedRole, availableRoles, proposals, isCube, hasSelection, change, swatch,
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
  const unknownRoleNote = visibleRoles.includes("unknown") && options.unknownPlaceProposals &&
    h("small", { text: "Unknown role: the record links to a place but does not say what happened there." });
  const roleLegend = hasSelection && visibleRoles.length > 0 && h("fieldset", { class: "wg-role-legend" },
    h("legend", { class: "visually-hidden", text: "Place roles" }),
    visibleRoles.map(role => h("label", {},
      h("input", { type: "checkbox", checked: role === "unknown" ? options.unknownPlaceProposals : roles.includes(role),
        disabled: fixedRole, "data-geography-control": `role-${role}`,
        onchange: () => role === "unknown" ? toggleProposals() : toggleRole(role) }),
      swatch(role), h("span", { text: role === "unknown" ? "Unknown place role" : placeRoles[role] }))),
    (includeProposed || options.unknownPlaceProposals) && h("span", { class: "wg-proposals-active" },
      h("span", { class: "wg-proposal-key", "aria-hidden": "true" }), "Proposed evidence"),
    !isCube && unknownRoleNote);
  return { roleLegend, unknownRoleNote, toggleProposals };
}

export function cameraControls({ isCube, perspectives, change, europeButton, worldButton }) {
  return h("div", { class: "wg-actions wg-camera", role: "group", "aria-label": "Camera controls" },
    perspectives,
    isCube && h("div", { class: "wg-orbit-tools" },
      button("↶", () => change({ yaw: -15 * DEG }), "Rotate left"),
      button("↷", () => change({ yaw: 15 * DEG }), "Rotate right"),
      button("↑", () => change({ pitch: 8 * DEG }), "Tilt up"),
      button("↓", () => change({ pitch: -8 * DEG }), "Tilt down")),
    tool("plus", "Zoom in", () => change({ zoom: 1.25 })),
    tool("minus", "Zoom out", () => change({ zoom: 0.8 })),
    europeButton, worldButton,
  );
}
