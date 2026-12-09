// Marks of the seven provenance states (site/DESIGN.md#provenance-view). The fills live in
// shared/states.css and read the --state-* tokens; this module draws the patterns they refer to
// and the swatch, so a legend mark is the same drawing as the area it names.
import { svg } from "./dom.js";

export const STATE_PATTERNS = { darkHatch: "state-hatch-dark", lightHatch: "state-hatch-light", dots: "state-dots", lines: "state-lines" };

function hatch(id, ground) {
  const pattern = svg("pattern", { id, width: 5, height: 5, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" });
  pattern.append(svg("rect", { width: 5, height: 5, class: `state-p-${ground}` }),
    svg("rect", { width: 2, height: 5, class: "state-p-hatch" }));
  return pattern;
}

/** One hidden SVG with the pattern definitions; mount it once per page that draws states. */
export function statePatterns() {
  const dots = svg("pattern", { id: STATE_PATTERNS.dots, width: 4, height: 4, patternUnits: "userSpaceOnUse" });
  dots.append(svg("rect", { width: 4, height: 4, class: "state-p-ground" }),
    svg("circle", { cx: 2, cy: 2, r: 1.15, class: "state-p-dot" }));
  // Stated none: grey with fine ground-coloured rules, so it differs from the solid LLM fill by
  // structure as well as by lightness.
  const lines = svg("pattern", { id: STATE_PATTERNS.lines, width: 4, height: 4, patternUnits: "userSpaceOnUse" });
  lines.append(svg("rect", { width: 4, height: 4, class: "state-p-absent" }),
    svg("rect", { y: 3, width: 4, height: 1, class: "state-p-ground" }));
  const defs = svg("defs", {});
  defs.append(hatch(STATE_PATTERNS.darkHatch, "ink"), hatch(STATE_PATTERNS.lightHatch, "ground"), dots, lines);
  const root = svg("svg", { class: "state-defs", width: 0, height: 0, "aria-hidden": "true", focusable: "false" });
  root.append(defs);
  return root;
}

/** A framed square filled like the state's area in a mosaic tile or table bar. */
export function stateSwatch(state, size = 16) {
  const mark = svg("svg", { class: "state-swatch", width: size, height: size, "aria-hidden": "true", focusable: "false" });
  mark.append(svg("rect", { x: 0.5, y: 0.5, width: size - 1, height: size - 1, class: "state-shape state-frame", "data-state": state }));
  return mark;
}
